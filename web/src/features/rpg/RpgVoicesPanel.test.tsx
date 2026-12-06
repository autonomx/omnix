import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { RpgVoicesPanel } from './RpgVoicesPanel';
import { voiceAutoplay } from './rpgVoices';

const CAST = {
  ok: true, session_id: 'campaign:test',
  cast: [{ speaker_id: 'narrator', name: 'The narrator', voice_id: 'default', chosen_by: 'auto' },
    { speaker_id: 'npc:liora-fen', name: 'Liora Fen', voice_id: 'default', chosen_by: 'auto' }],
  voices: [{ voice_id: 'default', name: 'The narrator’s voice', description: 'clear', castable: true },
    { voice_id: 'calm', name: 'Calm', description: 'an adult man, calm', castable: true },
    { voice_id: 'my-clone', name: 'my-clone', description: '', castable: false }],
};

describe('RpgVoicesPanel', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
  });

  it('lists everyone who speaks with any voice in the library to choose; auto-play is off until switched on', async () => {
    window.localStorage.setItem('omnix:rpg:selected-session-id', 'campaign:test');
    const puts: Array<{ url: string; body: unknown }> = [];
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const isRequest = typeof input === 'object' && 'method' in input;
      const method = (isRequest ? (input as Request).method : init?.method) ?? 'GET';
      const url = decodeURIComponent((isRequest ? (input as Request).url : String(input)).replace(/^https?:\/\/[^/]+/, ''));
      if (method === 'PUT') {
        const text = isRequest ? await (input as Request).clone().text() : String(init?.body ?? '');
        puts.push({ url, body: JSON.parse(text) });
        return new Response(JSON.stringify({ ...CAST, cast: [CAST.cast[0], { ...CAST.cast[1], voice_id: 'my-clone', chosen_by: 'player' }] }),
          { status: 200 });
      }
      return new Response(JSON.stringify(CAST), { status: 200 });
    }));

    render(<RpgVoicesPanel />);
    const liora = await screen.findByLabelText('Liora Fen');
    expect(voiceAutoplay()).toBe(false);
    expect(screen.getByRole('button', { name: 'Read aloud' })).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByRole('button', { name: "Play Liora Fen's voice" })).toBeInTheDocument();
    // Both parts were given the same voice automatically: the panel says why, and how to tell them apart.
    expect(screen.getByText(/some parts\s+share one/)).toBeInTheDocument();
    // The castable voices, then the rest of the library: a clone of one's own may be chosen by hand.
    expect(within(liora).getByRole('group', { name: 'Cast automatically' })).toBeInTheDocument();
    expect(within(liora).getByRole('group', { name: 'Your library' })).toHaveTextContent('my-clone');
    expect(screen.getAllByText('Matched to the part')).toHaveLength(2);
    fireEvent.change(liora, { target: { value: 'my-clone' } });
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent("Liora Fen's voice chosen."));
    expect(puts).toEqual([{ url: '/api/rpg/sessions/campaign:test/voices/npc:liora-fen', body: { voice_id: 'my-clone' } }]);
    expect(screen.getByText('Your choice')).toBeInTheDocument();
    expect(screen.getByLabelText('Liora Fen')).toHaveValue('my-clone');
    fireEvent.click(screen.getByRole('button', { name: 'Read aloud' }));
    expect(voiceAutoplay()).toBe(true);
  });

  it('says when a choice could not be saved, and does not stay saving', async () => {
    window.localStorage.setItem('omnix:rpg:selected-session-id', 'campaign:test');
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = (typeof input === 'object' && 'method' in input ? (input as Request).method : init?.method) ?? 'GET';
      if (method === 'PUT') throw new TypeError('the network went away');
      return new Response(JSON.stringify(CAST), { status: 200 });
    }));

    render(<RpgVoicesPanel />);
    const liora = await screen.findByLabelText('Liora Fen');
    fireEvent.change(liora, { target: { value: 'calm' } });
    await waitFor(() => expect(screen.getByRole('status')).toHaveTextContent('The voice could not be saved.'));
    expect(screen.queryByText('Saving…')).not.toBeInTheDocument();
    expect(liora).toBeEnabled();
  });
});

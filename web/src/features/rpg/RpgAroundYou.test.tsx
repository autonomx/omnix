import { fireEvent, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../test/renderWithProviders';
import type { RpgTalkThread } from './api/rpgTalkClient';
import { aroundYouRefetch, PENDING_REFETCH_MS, RpgAroundYou, RpgOverheard } from './RpgAroundYou';
import { isUnread, markRead } from './rpgTalkRead';

const aroundYou = vi.fn();
const call = vi.hoisted(() => ({ open: false }));

vi.mock('../assistant', () => ({ useLiveCallOpen: () => call.open }));
const overheard = vi.fn();

vi.mock('./api/rpgTalkClient', () => ({
  rpgTalkClient: {
    aroundYou: (...args: unknown[]) => aroundYou(...args),
    overheard: (...args: unknown[]) => overheard(...args),
  },
}));

const THREAD: RpgTalkThread = {
  id: 'talk:7:loc:grove', place: 'loc:grove', place_name: 'The Grove', minute: 1230, kind: 'hook',
  speakers: [{ id: 'npc:liora', name: 'Liora Fen' }, { id: 'npc:orik', name: 'Orik' }], lead_speaker: 'npc:liora',
  gist: 'Liora Fen tells Orik the ferry stopped running last spring.', learns: true, work: false, lead: 'pending',
  state: 'written',
  lines: [{ speaker: 'npc:liora', text: 'The ferry stopped running last spring.' }, { speaker: 'npc:orik', text: 'Since spring?' }],
};

describe('RpgAroundYou', () => {
  beforeEach(() => {
    window.localStorage.clear();
    aroundYou.mockReset();
    overheard.mockReset();
    call.open = false;
  });

  it('shows the threads here with an unread dot, and opens one to its lines without changing anything else', async () => {
    aroundYou.mockResolvedValue({ shown: true, threads: [THREAD] });
    const join = vi.fn();
    renderWithProviders(<RpgAroundYou onJoin={join} sessionId="c1" />);
    const row = await screen.findByRole('button', { name: /Liora Fen and Orik/ });
    expect(screen.getByLabelText('unread')).toBeTruthy();
    expect(screen.getByLabelText('may lead to work')).toBeTruthy();  // the lead noted
    fireEvent.click(row);
    expect(screen.getByText('The ferry stopped running last spring.')).toBeTruthy();
    expect(screen.getByText('The Grove · 20:30')).toBeTruthy();
    expect(screen.queryByLabelText('unread')).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Join in' }));
    expect(join).toHaveBeenCalledWith(THREAD, 'npc:liora');
    fireEvent.click(screen.getByRole('button', { name: 'Speak to Orik' }));
    expect(join).toHaveBeenLastCalledWith(THREAD, 'npc:orik');
  });

  it('shows the gist while the lines are written, and nothing while both talk settings are off', async () => {
    aroundYou.mockResolvedValue({ shown: true, threads: [{ ...THREAD, state: 'pending', lines: [] }] });
    const { unmount } = renderWithProviders(<RpgAroundYou onPlay={vi.fn()} sessionId="c1" />);
    fireEvent.click(await screen.findByRole('button', { name: /Liora Fen and Orik/ }));
    expect(screen.getByText(/listening/)).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Play' })).toBeNull();  // no lines, no play button
    unmount();
    aroundYou.mockResolvedValue({ shown: false, threads: [THREAD] });
    renderWithProviders(<RpgAroundYou sessionId="c2" />);
    await vi.waitFor(() => expect(aroundYou).toHaveBeenCalledWith('c2'));
    expect(screen.queryByLabelText('Around you')).toBeNull();
  });

  it('plays the written lines on a press, and not during a live call', async () => {
    aroundYou.mockResolvedValue({ shown: true, threads: [THREAD] });
    const play = vi.fn();
    const { unmount } = renderWithProviders(<RpgAroundYou onPlay={play} sessionId="c1" />);
    fireEvent.click(await screen.findByRole('button', { name: /Liora Fen and Orik/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Play' }));
    expect(play).toHaveBeenCalledWith(THREAD);
    unmount();
    call.open = true;
    renderWithProviders(<RpgAroundYou onPlay={play} sessionId="c3" />);
    fireEvent.click(await screen.findByRole('button', { name: /Liora Fen and Orik/ }));
    expect((screen.getByRole('button', { name: 'Play' }) as HTMLButtonElement).disabled).toBe(true);
  });

  it('re-reads only while a thread is pending', () => {
    expect(aroundYouRefetch({ threads: [THREAD] })).toBe(false);
    expect(aroundYouRefetch({ threads: [THREAD, { ...THREAD, state: 'pending' }] })).toBe(PENDING_REFETCH_MS);
    expect(aroundYouRefetch(undefined)).toBe(false);
  });

  it('marks a thread unread again when more lines came than when it was opened, and keeps 200 marks', () => {
    markRead('c1', 'talk:1:x', 0);
    expect(isUnread('c1', 'talk:1:x', 0)).toBe(false);
    expect(isUnread('c1', 'talk:1:x', 3)).toBe(true);  // its lines arrived after a look at the gist
    expect(isUnread('c2', 'talk:1:x', 0)).toBe(true);  // per campaign
    for (let index = 0; index < 205; index += 1) {
      markRead('c1', `talk:${index + 10}:x`, 1);
    }
    expect(isUnread('c1', 'talk:1:x', 0)).toBe(true);  // the oldest marks are let go
    expect(isUnread('c1', 'talk:214:x', 1)).toBe(false);
  });

  it('lists the journal\'s Overheard with lines or gist', async () => {
    overheard.mockResolvedValue([{ ...THREAD, gave: true }, { ...THREAD, id: 'talk:3:x', state: 'gist', lines: [], gist: 'Weather.' }]);
    renderWithProviders(<RpgOverheard sessionId="c1" />);
    expect(await screen.findByText('Since spring?')).toBeTruthy();
    expect(screen.getByText('Weather.')).toBeTruthy();
  });
});

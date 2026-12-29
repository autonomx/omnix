import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { rpgTalkClient } from './api/rpgTalkClient';
import { waitingOf } from './rpgWaiting';
import { RpgWaitingStrip } from './RpgWaitingStrip';

const card = { kind: 'structured_action', type: 'rest', slots: { confirm_supplies: true } };
const session = {
  unfinished: {
    question: {
      question: 'You have food for two days and the road takes four. Go anyway?', line: 'I set off for the old road',
      choices: [{ label: 'Go on with it anyway', command: 'I go anyway.', kind: 'travel', action: card }],
    },
    acts: [{ said: 'wait an hour', card: { label: 'Wait an hour', command: 'I wait an hour.', kind: 'wait', action: card } }],
  },
};

function show(value: unknown, busy = false) {
  const onPlay = vi.fn();
  const onChanged = vi.fn();
  render(<RpgWaitingStrip busy={busy} onChanged={onChanged} onPlay={onPlay} sessionId="s1" waiting={waitingOf(value)} />);
  return { onPlay, onChanged };
}

afterEach(() => vi.restoreAllMocks());

describe('RpgWaitingStrip', () => {
  it('shows nothing when nothing waits', () => {
    expect(waitingOf({ unfinished: {} })).toBeUndefined();
    expect(waitingOf(undefined)).toBeUndefined();
    show({ unfinished: { acts: [] } });
    expect(screen.queryByRole('region')).toBeNull();
  });

  it('shows the question with its answers first, and the acts as what comes after', () => {
    const { onPlay } = show(session);
    expect(screen.getByRole('region', { name: 'The game asked' }).textContent).toContain('food for two days');
    expect(screen.getByText('Then: wait an hour')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Wait an hour' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Go on with it anyway' }));
    expect(onPlay).toHaveBeenCalledWith('I go anyway.', card);
  });

  it('offers the acts of the line in order once no question is open', () => {
    const { onPlay } = show({ unfinished: { acts: session.unfinished.acts } });
    fireEvent.click(screen.getByRole('button', { name: 'Wait an hour' }));
    expect(onPlay).toHaveBeenCalledWith('I wait an hour.', card);
  });

  it('lets go of the question, then of the acts, and reads the campaign again', async () => {
    const setAside = vi.spyOn(rpgTalkClient, 'setAside').mockResolvedValue('');
    const { onChanged } = show(session);
    fireEvent.click(screen.getByRole('button', { name: 'Never mind' }));
    await waitFor(() => expect(onChanged).toHaveBeenCalled());
    expect(setAside).toHaveBeenCalledWith('s1', 'question');
  });

  it('says why when it could not be let go of', async () => {
    vi.spyOn(rpgTalkClient, 'setAside').mockResolvedValue('A turn is still being told.');
    show({ unfinished: { acts: session.unfinished.acts } });
    fireEvent.click(screen.getByRole('button', { name: 'Let go' }));
    expect((await screen.findByRole('alert')).textContent).toBe('A turn is still being told.');
  });

  it('waits for the turn on its way', () => {
    show(session, true);
    expect(screen.getByRole<HTMLButtonElement>('button', { name: 'Never mind' }).disabled).toBe(true);
  });
});

import { fireEvent, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders as render } from '../../test/renderWithProviders';
import { RpgItemPanel } from './RpgItemPanel';
import type { RpgItemUiAction } from './rpgItemUiState';

const action: RpgItemUiAction = {
  id: 'use:field-kit',
  kind: 'use',
  label: 'Use',
  detail: 'Use the Field Kit.',
  mode: 'loadout',
  command: 'Use Field Kit',
  payload: { action: 'use', item_name: 'Field Kit' },
};

const fieldKit = { label: 'Field Kit', icon: '🧰', count: '1', category: 'tool', description: 'mends torn straps' };

describe('RpgItemPanel', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows a thing with no description the one written for its world, saying so while it is written (Q-129)', async () => {
    let calls = 0;
    const asked: string[] = [];
    vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
      const path = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url;
      asked.push(path);
      calls += 1;
      return Response.json(calls === 1
        ? { ok: true, session_id: 's', item_id: 'item:knife', description: '', pending: true }
        : { ok: true, session_id: 's', item_id: 'item:knife', description: 'A short blade with a worn grip', pending: false });
    }));
    const knife = { label: 'Utility Knife', icon: '🗡', count: '1', category: 'weapon', itemId: 'item:knife' };
    render(<RpgItemPanel actions={[]} item={knife} sessionId="s" />);

    const card = () => screen.getByLabelText('Selected item details: Utility Knife');
    await waitFor(() => expect(card()).toHaveTextContent('Writing a description…'));
    await waitFor(() => expect(card()).toHaveTextContent('A short blade with a worn grip.'), { timeout: 5000 });
    expect(asked[0]).toContain('/api/rpg/sessions/s/items/item%3Aknife/description');
  });

  it('asks for nothing for a thing with its own description', () => {
    const fetched = vi.fn();
    vi.stubGlobal('fetch', fetched);
    render(<RpgItemPanel actions={[]} item={{ ...fieldKit, itemId: 'item:kit' }} sessionId="s" />);
    expect(fetched).not.toHaveBeenCalled();
  });

  it('asks the player to select something when nothing is', () => {
    render(<RpgItemPanel actions={[]} />);

    expect(screen.getByText('Select something you carry.')).toBeInTheDocument();
  });

  it('shows what the world says of the selected item, with no model call', () => {
    render(<RpgItemPanel actions={[action]} item={fieldKit} />);

    const detailCard = screen.getByLabelText('Selected item details: Field Kit');
    expect(detailCard).toHaveTextContent('tool');
    expect(detailCard).toHaveTextContent('Mends torn straps.');
    expect(detailCard).toHaveTextContent('1 carried');
    expect(detailCard).toHaveTextContent('StatusCarried');
  });

  it('applies selected item actions through its callback', () => {
    const onApplyAction = vi.fn();
    render(<RpgItemPanel actions={[action]} item={fieldKit} onApplyAction={onApplyAction} />);

    fireEvent.click(screen.getByRole('button', { name: 'Use' }));

    expect(onApplyAction).toHaveBeenCalledWith(action);
  });

  it('holds actions while one is on its way, and without a campaign', () => {
    const { unmount } = render(<RpgItemPanel actions={[action]} item={fieldKit} isPending />);
    expect(screen.getByRole('button', { name: 'Use' })).toBeDisabled();
    unmount();
    render(<RpgItemPanel actions={[{ ...action, disabled: true }]} item={fieldKit} />);
    expect(screen.getByRole('button', { name: 'Use' })).toHaveAttribute('title', 'Use: Start or load a campaign first.');
  });
});

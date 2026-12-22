import { screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { renderWithProviders } from '../../test/renderWithProviders';
import { RpgChronicle } from './RpgChronicle';

const chronicle = vi.fn();

vi.mock('./api/rpgChronicleClient', () => ({
  rpgChronicleClient: { chronicle: (...args: unknown[]) => chronicle(...args) },
}));

describe('RpgChronicle', () => {
  beforeEach(() => {
    chronicle.mockReset();
  });

  it('shows what the hero knows, by season, newest first', async () => {
    chronicle.mockResolvedValue({
      ok: true, ended: false,
      seasons: [
        { label: 'Autumn, year 2', rows: [{ day: 300, kind: 'death', act: 'died', text: 'Old Tam died.', cause: '' },
          { day: 299, kind: 'fact', act: 'landed', text: 'Bread is dear.', cause: 'You signed the grain away.' }] },
        { label: 'Summer, year 2', rows: [{ day: 200, kind: 'wedding', act: 'wed', text: 'Ada and Bram were wed.', cause: '' }] },
      ],
    });
    renderWithProviders(<RpgChronicle sessionId="c1" />);
    expect(await screen.findByText('Old Tam died.')).toBeInTheDocument();
    expect(screen.getByText('You signed the grain away.')).toHaveClass('rpg-chronicle-cause');
    expect(document.querySelectorAll('.rpg-chronicle-cause')).toHaveLength(1);
    const headings = screen.getAllByRole('heading').map((heading) => heading.textContent);
    expect(headings).toEqual(['Autumn, year 2', 'Summer, year 2']);
    expect(chronicle).toHaveBeenCalledWith('c1');
    expect(screen.queryByText(/whole chronicle is open/)).not.toBeInTheDocument();
  });

  it('says when nothing is recorded, and when the whole chronicle is open', async () => {
    chronicle.mockResolvedValue({ ok: true, ended: true, seasons: [] });
    renderWithProviders(<RpgChronicle sessionId="c1" />);
    expect(await screen.findByText(/whole chronicle is open/)).toBeInTheDocument();
    expect(screen.getByText(/Nothing recorded yet/)).toBeInTheDocument();
  });
});
